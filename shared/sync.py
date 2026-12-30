"""One command to keep the Ticino map the same in BeamNG and in Godot (shared/README.md).

    python shared/sync.py status        --level <map> [--package <pkg>]     what changed, on which side, which tiles
    python shared/sync.py to-godot      --level <map> --package <pkg>       the Godot package with the latest map and the edits
    python shared/sync.py to-beamng     --level <map>                       the edits made in Godot into files for BeamNG
    python shared/sync.py import-beamng <changed folder> --level <map>      changes made in BeamNG's editor into edits
    python shared/sync.py check         --level <map> --package <pkg>       are the two maps the same?
    python shared/sync.py archive       --level <map>                       put away the edits the pipeline has taken over

<map>: a folder that holds levels/ticino, the unpacked zips of a release (repeat --level for the base and more zones). It is
never written to. Every command that writes has --dry-run and says first what it will change.
Exit code: 0 done, 1 there is something to decide (a conflict, a difference), 2 it could not run.
"""
import argparse
import collections
import getpass
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if __package__ in (None, ""):
    sys.path[0] = os.path.dirname(HERE)                     # not shared/ itself: its modules are shared.<name>

from shared import apply, check, edits, importer, manifest  # noqa: E402
from shared.grid import ROOT, Grid  # noqa: E402
from shared.level import Level, put, write_in_place, write_overlay  # noqa: E402

EXPORTER = os.path.join(ROOT, "godot", "export", "export_zone.py")


class Stop(Exception):
    pass


def say(*a):
    print(*a, flush=True)


class Work:
    """The level folders, the edits and what they would do."""

    def __init__(self, a, grid, need_level=True):
        self.a, self.grid, self.shared = a, grid, a.shared
        self.levels = [Level(d, grid) for d in a.level or []]
        for lv, d in zip(self.levels, a.level or []):
            if not os.path.isdir(lv.dir):
                raise Stop(f"{d} is not a folder")
        if need_level and not any(lv.zones for lv in self.levels):
            raise Stop("no zone found: give --level <folder that holds levels/ticino> (an unpacked zone zip)")
        zones = [z for lv in self.levels for z in lv.zones]
        if len(zones) != len(set(zones)):
            raise Stop("a zone is in two of the --level folders")
        self.edits, bad = edits.load(self.shared, grid)
        if bad:
            raise Stop("edit files that cannot be read, nothing was done:\n" + "\n".join(f"  {p}: {w}" for p, w in bad))
        self.plans = []
        for lv in self.levels:
            gone = apply.stale(lv, self.edits, edits.archived(self.shared))
            if gone:
                raise Stop(f"{lv.dir} holds edits that shared/edits does not have in that form ({', '.join(gone[:3])}...): "
                           "start from the published zone")
            linked = {e["id"]: apply.link_lights(lv, e) for e in self.edits if e["zone"] in lv.zones}
            self.edits = [linked.get(e["id"], e) for e in self.edits]
            self.plans.append((lv, apply.plan(lv, self.edits)))
        self.status = {}
        for _, pl in self.plans:
            self.status.update(pl.status)
        self.conflicts = [c for _, pl in self.plans for c in pl.conflicts]

    def execute(self):
        for lv, pl in self.plans:
            apply.execute(lv, pl, self.edits, self.shared, self.a.map_version)

    def pending(self):
        return [e for e in self.edits if self.status.get(e["id"]) == "pending"]


def line(e):
    """One edit in a line."""
    at = "%d_%d" % tuple(e["tile"])
    if e["type"] == "object":
        b, a = e.get("before"), e.get("after")
        name = (a or b)["asset"].rsplit("/", 1)[-1]
        if b is None:
            what = f"add {name}"
        elif a is None:
            what = f"delete {name}"
        elif a["asset"] != b["asset"]:
            what = f"replace {b['asset'].rsplit('/', 1)[-1]} with {name}"
        else:
            d = [y - x for x, y in zip(b["p"], a["p"])]
            what = f"change {name}" + (" (moved %+.2f %+.2f %+.2f m)" % tuple(d) if any(d) else "")
        what += " and its light" * bool(e.get("linked"))
    elif e["type"] == "terrain":
        t = e["terrain"]
        n = {k: sum(len(r[2]) for r in v) for k, v in t.items()}
        what = "ground: " + ", ".join(f"{v} {k} samples" for k, v in n.items())
        if t.get("height"):
            d = [y - x for r in t["height"] for x, y in zip(r[2], r[3])]
            s = 3500 / 65535
            what += f" ({min(d) * s:+.2f} to {max(d) * s:+.2f} m)"
    elif e["type"] == "note":
        what = "note: " + e["note"]["text"].strip().splitlines()[0][:80]
    else:
        what = f"{e['data']['kind']} {e['data']['key']}"
    return f"{e['zone']} {at}  {what}  [{e['id'][:8]}, {e['author']}]"


def show_conflicts(w):
    for c in w.conflicts:
        e = next(e for e in w.edits if e["id"] == c["edit"])
        say(f"  CONFLICT {line(e)}\n    {c['reason']} ({c['target']})")
        for k, name in (("before", "the edit was made on"), ("after", "the edit wants"), ("map", "the map has now")):
            v = c.get(k)
            if isinstance(v, dict):
                v = f"{v['asset'].rsplit('/', 1)[-1]} at {', '.join('%.2f' % x for x in v['p'])}"
            say(f"    {name}: {v if v is not None else 'nothing'}")


def show(w):
    by = collections.defaultdict(list)
    for e in w.edits:
        by[w.status.get(e["id"], "no level")].append(e)
    for st, title in (("pending", "to bring into BeamNG"), ("applied", "in the map already"),
                      ("absorbed", "taken over by the pipeline: sync.py archive puts them away"),
                      ("deferred", "start points, races, signs, lights as data: kept, but this version does not apply them yet"),
                      ("note", "notes: work for the pipeline"), ("no level", "of zones not in --level")):
        if by[st]:
            say(f"{len(by[st])} {title}")
            for e in by[st]:
                say("  " + line(e))
    if w.conflicts:
        say(f"{len(w.conflicts)} in conflict: nothing is done with them until one version is chosen")
        show_conflicts(w)
    for lv, pl in w.plans:
        for p in apply.problems(lv, pl):
            say("  note: " + p)
    if not w.edits:
        say("no edits in shared/edits")


def package_diff(w):
    """{tile: kinds} the package must redo for the level with its edits (done in memory), or None if it cannot be told."""
    p = os.path.join(w.a.package, "manifest.json")
    if not os.path.exists(p):
        return None
    man = json.load(open(p, encoding="utf-8"))
    old = man.get("sources")
    if not old:
        return None
    new = {}
    for lv in w.levels:
        h = Memory(lv)
        for t in old:
            cx, cy = (int(v) for v in t.split("_"))
            if w.grid.zone_of_tile(cx, cy) in lv.zones:
                new[t] = h.tile_sources(cx, cy)
    return manifest.diff({t: v for t, v in old.items() if t in new}, new)


class Memory(manifest.Hasher):
    """Hashes of a level as it will be written."""

    def __init__(self, level):
        super().__init__(level)
        import hashlib
        self._f = {p: hashlib.sha256(d).digest() for p, d in level.outputs().items()}


# ------------------------------------------------------------------ the commands
def status(w):
    show(w)
    if w.a.package and w.levels:
        w.execute()
        d = package_diff(w)
        if d is None:
            say("Godot: the package has no record of its sources, everything will be looked at")
        else:
            say(f"Godot: {len(d)} tiles to update" + "".join(f"\n  {t}: {', '.join(k)}" for t, k in list(d.items())[:40]))
    return 1 if w.conflicts else 0


def to_beamng(w):
    show(w)
    pend = w.pending()
    w.execute()
    files = [(lv, p) for lv, _ in w.plans for p, d in lv.outputs().items() if not lv.same(p, d)]
    say(f"{len(files)} files of the level change" + "".join(f"\n  {p}" for _, p in files[:30]) + ("\n  ..." if len(files) > 30 else ""))
    if w.a.dry_run:
        say("dry run: nothing was written")
        return 1 if w.conflicts else 0
    for e in pend:
        if "linked" in e:
            edits.save(w.shared, e)                         # the light it found, for good
    if w.a.in_place:
        for lv, _ in w.plans:
            write_in_place(lv)
    else:
        n = one_overlay(w, w.a.overlay)
        say(f"{n} files written to {w.a.overlay}: put its levels folder into BeamNG's user folder to try them "
            "(they win over the zips; take them away afterwards)")
    if w.conflicts:
        p = os.path.join(w.a.overlay, "conflicts.json")
        put(p, (json.dumps(w.conflicts, indent=1) + "\n").encode())
        say(f"the conflicts are in {p}")
    if not w.a.no_branch:
        branch(w)
    return 1 if w.conflicts else 0


def one_overlay(w, out):
    """The changed files of every level folder in one overlay each, joined. Returns how many were written or removed."""
    first = Joined(w.grid, [lv for lv, _ in w.plans])
    a, b = write_overlay(first, out)
    return len(a) + len(b)


class Joined:
    """Several level folders of different zones as one, for write_overlay."""

    def __init__(self, grid, levels):
        self.levels, self.dir = levels, levels[0].dir

    def outputs(self):
        return {p: d for lv in self.levels for p, d in lv.outputs().items() if not lv.same(p, d)}

    def same(self, p, d):
        return False


def git(*a, env=None, inp=None):
    r = subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True, env=env, input=inp)
    if r.returncode:
        raise Stop(f"git {a[0]}: {r.stderr.strip()}")
    return r.stdout.strip()


def branch(w):
    """The edits not yet in git as a commit on a new branch from the current commit. The files, the index and the branch one
    works on stay as they are, and nothing is pushed."""
    if os.path.realpath(w.shared) != os.path.realpath(HERE):
        return
    what = ["shared/edits", "shared/models"]
    todo = git("status", "--porcelain", "--", *what)
    if not todo:
        say("git: no new edits")
        return
    e = max(w.edits, key=edits.order, default=None)
    name = w.a.branch or "edits/" + (e["created"][:19].replace(":", "").replace("-", "").replace("T", "-") if e else "none")
    if git("branch", "--list", name):
        name += "-" + edits.now()[11:19].replace(":", "")
    with tempfile.TemporaryDirectory() as d:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(d, "index"))
        git("read-tree", "HEAD", env=env)
        git("add", "-A", "--", *[p for p in what if os.path.isdir(os.path.join(ROOT, p))], env=env)
        tree = git("write-tree", env=env)
        msg = f"Shared edits: {len(todo.splitlines())} files\n\n" + "\n".join("- " + line(e) for e in w.edits[-50:])
        c = git("commit-tree", tree, "-p", "HEAD", "-F", "-", env=env, inp=msg)
    git("branch", name, c)
    say(f"git: branch {name} has the edits (not pushed, no pull request)")


def to_godot(w):
    a = w.a
    if not a.package:
        raise Stop("--package <folder of the Godot package> is missing")
    show(w)
    w.execute()
    d = package_diff(w)
    if d is None:
        say("the package is new or has no record of its sources: all its tiles are looked at")
    else:
        say(f"{len(d)} tiles to update" + "".join(f"\n  {t}: {', '.join(k)}" for t, k in list(d.items())[:40]))
    if a.dry_run:
        say("dry run: nothing was written")
        return 1 if w.conflicts else 0
    if d == {} and not a.force:
        say("the package is up to date")
        return 1 if w.conflicts else 0
    if not os.path.exists(a.exporter):
        raise Stop(f"the exporter {a.exporter} is not here")
    one_overlay(w, a.overlay)
    cmd = [sys.executable, a.exporter, "--src", a.overlay]
    for s in a.level:
        cmd += ["--src", s]
    cmd += ["--out", a.package, "--map-version", a.map_version]
    r = subprocess.run(cmd + a.exporter_args)
    if r.returncode:
        raise Stop(f"the exporter stopped with code {r.returncode}")
    return 1 if w.conflicts else 0


def check_(w):
    if not w.a.package:
        raise Stop("--package <folder of the Godot package> is missing")
    show(w)
    w.execute()                                             # the package is made from the map with the edits
    bad = 0
    for lv in w.levels:
        if not lv.zones:
            continue
        errors, notes, n = check.package(lv, w.a.package)
        say(f"{', '.join(lv.zones)}: {n['tiles']} tiles, {n['things']} things by ID, {n['heights']} heights compared")
        for x in notes:
            say("  " + x)
        for x in errors[:40]:
            say("  DIFFERENT " + x)
        if len(errors) > 40:
            say(f"  ... and {len(errors) - 40} more")
        bad += len(errors)
    say("the two maps are the same" if not bad else f"{bad} differences")
    return 1 if bad or w.conflicts else 0


def import_beamng(w):
    mod = importer.open_level(w.a.folder, w.grid)
    base = importer.open_level(w.a.base, w.grid) if w.a.base else next(
        (lv for lv in w.levels if set(lv.zones) & set(mod.zones)), None)
    if base is None:
        raise Stop("no --level with a zone of that folder")
    if type(base) is Level:
        have = set().union(*(r["edits"] for r in mod.records.values())) if mod.records else set()
        apply.execute(base, apply.plan(base, [e for e in w.edits if e["id"] in have]), [e for e in w.edits if e["id"] in have],
                      w.shared, w.a.map_version)            # the changed level was opened with these edits in it
    new, notes = importer.compare(base, mod, w.a.author, w.a.map_version)
    for e in new:
        e["created"] = edits.after(w.edits)
    say(f"{len(new)} changes found")
    for e in new:
        say("  " + line(e))
    for n in notes:
        say("  note: " + n)
    if w.a.dry_run:
        say("dry run: nothing was written")
        return 0
    for e in new:
        edits.save(w.shared, e)
    say(f"{len(new)} files written to shared/edits; next: sync.py to-godot")
    return 0


def archive(w):
    done = [e for e in w.edits if w.status.get(e["id"]) == "absorbed"]
    say(f"{len(done)} edits taken over by the pipeline")
    for e in done:
        say("  " + line(e))
        if not w.a.dry_run:
            to = os.path.join(edits.folder(w.shared), "archive", e["zone"], e["id"] + ".json")
            os.makedirs(os.path.dirname(to), exist_ok=True)
            os.replace(edits.path_of(w.shared, e), to)
    return 0


COMMANDS = {"status": status, "to-godot": to_godot, "to-beamng": to_beamng, "check": check_, "import-beamng": import_beamng,
            "archive": archive}


def main(argv=None, grid=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=COMMANDS)
    ap.add_argument("folder", nargs="?", help="import-beamng: the folder with the level changed in BeamNG")
    env = [d for d in os.environ.get("MNG_LEVEL", "").split(os.pathsep) if d]
    ap.add_argument("--level", action="append", help="folder that holds levels/ticino; default: MNG_LEVEL")
    ap.add_argument("--package", default=os.environ.get("MNG_PACKAGE"), help="the Godot package; default: MNG_PACKAGE")
    ap.add_argument("--base", help="import-beamng: the zone as it was before, when the changed folder is a zone's own level")
    ap.add_argument("--dry-run", action="store_true", help="only say what would change")
    ap.add_argument("--overlay", default=os.path.join(tempfile.gettempdir(), "mng_overlay"), help="where the changed files go")
    ap.add_argument("--in-place", action="store_true", help="to-beamng: change the level folder itself (a copy of one's own)")
    ap.add_argument("--branch", help="to-beamng: the name of the git branch for the new edits")
    ap.add_argument("--no-branch", action="store_true")
    ap.add_argument("--author", default=os.environ.get("MNG_AUTHOR") or getpass.getuser())
    ap.add_argument("--map-version", default="")
    ap.add_argument("--force", action="store_true", help="to-godot: run the exporter also when nothing changed")
    ap.add_argument("--shared", default=HERE, help=argparse.SUPPRESS)
    ap.add_argument("--exporter", default=EXPORTER, help=argparse.SUPPRESS)
    a, a.exporter_args = ap.parse_known_args(argv)
    a.level = a.level or env
    if a.exporter_args and a.command != "to-godot":
        ap.error(f"unknown arguments: {' '.join(a.exporter_args)}")
    if (a.command == "import-beamng") != bool(a.folder):
        ap.error("import-beamng, and only it, takes a folder")
    if not a.map_version:
        p = os.path.join(a.package or "", "manifest.json")
        a.map_version = json.load(open(p, encoding="utf-8")).get("map_version", "") if a.package and os.path.exists(p) else ""
        a.map_version = a.map_version or "unknown"
    try:
        need = a.command != "status" and not (a.command == "import-beamng" and a.base)
        return COMMANDS[a.command](Work(a, grid or Grid(), need_level=need))
    except (Stop, ValueError, OSError) as e:
        say(f"stopped: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
