"""The changes michi made in the Godot editor or in the World Editor (shared/edits), put on the finished level of a zone.

shared/ holds one small file per change: a lamp moved, a tree taken out, ground raised, a house added (shared/README.md). Here
the zone gets the ones that name it. Every edit says what it found (before) and what it leaves (after):
  - the zone is as it was: the edit is applied;
  - the zone has it already: nothing happens, so a second run changes no file;
  - the pipeline changed the same thing meanwhile: the edit is left out whole, a ::warning names it and the report holds both
    versions. A build never stops for it and nothing is chosen for michi (shared/sync.py check shows it).
levels/<zone>/shared_edits.json keeps the edits the zone has and the IDs of what they moved; beamng/ticino/region_slice.py takes
it along to z/<zone>/, where shared/sync.py reads it.

Ticino zones only. On a finished zone, without a build: swap_buildings.py --steps shared_edits (minutes); the slice of the zone
(ticino_all.yml) then makes its tiles and collision cells again.

    python shared_edits.py LEVELROOT [--report x.json]        the zone of MAGLIASO_ZONE
"""
import json
import os
import sys
import time

from config import LEVEL_NAME

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SHARED = os.path.join(REPO, "shared")


def shared_edits_step(root, report=None, shared=SHARED, grid=None):
    sys.path.insert(0, REPO)
    try:
        from shared import apply, edits, level
        from shared.grid import Grid
        from shared.plain import PlainZone
    finally:
        sys.path.remove(REPO)
    t0 = time.time()
    grid = grid or Grid()
    rep = {"zone": LEVEL_NAME, "applied": [], "had": [], "conflicts": [], "files": []}
    found, bad = edits.load(shared, grid, [LEVEL_NAME])
    for p, why in bad:                                      # a broken file must not cost a build of hours
        print(f"::warning::shared_edits: {p} left out, {why}", flush=True)
    rep["broken"] = [p for p, _ in bad]
    todo = [e for e in found if e["type"] in ("object", "terrain")]
    if todo:                                                # reading a whole zone takes 20 s: only for something to do
        lv = PlainZone(os.path.join(root, "levels", LEVEL_NAME), LEVEL_NAME, grid)
        old = apply.stale(lv, todo, edits.archived(shared))
        if old:
            print(f"::warning::shared_edits: {LEVEL_NAME} holds edits that shared/edits no longer has: {', '.join(old)}; "
                  "only a full build, or the zone of the last one, is without them", flush=True)
        todo = [apply.link_lights(lv, e) for e in todo]
        pl = apply.plan(lv, todo)
        for c in pl.conflicts:
            print(f"::warning::shared_edits: {c['edit']} left out, {c['reason']} ({c['target']})", flush=True)
        for n in apply.problems(lv, pl):
            print("shared_edits:", n, flush=True)
        rep.update(applied=pl.of("pending"), had=pl.of("applied") + pl.of("absorbed"), conflicts=pl.conflicts, stale=old)
        if rep["applied"]:
            apply.execute(lv, pl, todo, shared, os.environ.get("GITHUB_SHA", "")[:12] or "local")
            rep["files"] = level.write_in_place(lv)
    rep["seconds"] = round(time.time() - t0, 1)
    print(f"shared_edits: {len(rep['applied'])} applied, {len(rep['had'])} there already, {len(rep['conflicts'])} left out, "
          f"{len(rep['files'])} files in {rep['seconds']} s", flush=True)
    if report:
        with open(report, "w", encoding="utf-8") as f:
            json.dump(rep, f, indent=1)
    return rep


if __name__ == "__main__":
    a = sys.argv[1:]
    shared_edits_step(a[0], a[a.index("--report") + 1] if "--report" in a else None)
