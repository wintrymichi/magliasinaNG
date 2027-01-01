# Build, nightly and release

Building the level, nightly patches, releases, branches and merges.

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## Building the level

- Mirror `.github/workflows/v3_build_test.yml` with `MAGLIASO_ROOT` etc. exported. Without the env vars,
  `config.py` falls back to Windows paths (`BEAMNG_USER = C:\Users\...`) and scripts silently find nothing
  (a mesh search returned no items until the build env was sourced).
  Fixed 2026-12-21: no personal fallbacks any more. Paths come from the environment or `beamng/pipeline/.env`
  (template `.env.example`, gitignored); `MAGLIASO_ROOT` is required, the others default to the workflow layout
  (DATASET = repo, BEAMNG_USER = ROOT/beamng_user, BEAMNG_GAME empty = built without the game). A relative or
  foreign path (`D:\...` on Linux) or a missing parent folder raises `config.ConfigError` at import.
  `python config.py` lists each path, its source and whether it exists.
- `build_level.py --help` used to start a FULL build (any `--x` that is not `--finish`/`--reuse-roads` was
  dropped, so no stage was named and every stage ran, deleting the level folder first). Since 2026-12-21
  `-h/--help` prints the stages and finish steps, and an unknown option stops with an error.
- Library versions live in ONE place since 2026-12-21: `beamng/pipeline/requirements.txt` (`requirements-dev.txt`
  adds pytest and ruff). nightly_build, nightly_patch, v3_build_test, tests and street_reference install it with
  `pip install -r`; change a version there, never in a workflow. street_reference's segmentation job keeps
  opencv-python-headless 4.13.0.92 (installed after requirements.txt), as it had before.
- A full build takes about 3.5 h; `build_level.py --finish <steps>` reruns single finish steps. After a
  container restart mid-build, resume from the failed step instead of starting over.
- Never run whole-terrain analysis (full 8192x8192 arrays, the 0.5 m DTM) while a build runs: it OOM-killed
  a pool worker and deadlocked the `optimize` step. Use small windows (memmap slices) during a build.
- The build rewrites files in `beamng/dati` (e.g. `ponti.json`). Run `git checkout -- beamng/dati` before
  committing, or generated data ends up in the commit.
- The cloud container idles when no turn is active: keep a foreground wait loop while a build runs
  (`timeout 590 bash -c 'until grep -qE "BUILD DONE|Traceback" LOG; do sleep 20; done'`).
- `optimize_level` used os.cpu_count() - 2 processes (14) and the OOM killer took the build and the Claude session on
  the 14 GB PC (2026-10-17): now OPT_WORKERS (default 4). Keep PATCH_WORKERS=2 and nothing else heavy meanwhile.

- **Only some houses changed**: no full build. `beamng/swap/list.txt` + `beamng/swap/stamp.txt` with `[swap]` in the commit message puts them on the latest
  stable release (`malcantone`) or on a finished Ticino zone in minutes (swap_buildings.yml). What it cannot do: docs/lezioni/ticino.md, "Only the changed
  buildings". The Malcantone's zip lands on the draft `malcantone-swap`; it goes to the players with `publish_zips.py`, after michi's OK.

## Branches, merges and rounds

- Started a full build on GitHub Actions for one thread while the other v3.0.40 threads were still working;
  michi stopped it. In a combined round, build only once, when every thread is ready (traffic_build.yml is manual).
- Merging the whole scalini branch into the traffic branch pulled 490 fix_review dumps (~850k lines). Base a
  thread branch on the integration branch and bring over only your own files.
- Force-pushing this branch or merging another thread's branch into it was blocked: hand the branch over and let
  the integrator merge it.
- PR #113 (switzerland-builder, which carries the whole `ticino` branch) was merged into main by mistake: 324 files,
  the Ticino and builder code, and it DELETED every Malcantone workflow of main (nightly_build, v3_build_test,
  release_*, pages...) and replaced the README. michi: "lasciare il malcantone nel main". Undone by a revert of the
  merge (`git revert -m 1 2f8b257`, PR from claude/project-thread-nc6c38), no force-push: main's tree is again the one
  of 33dc6d2 (v3.1.1). The Ticino work stays on `ticino` and `switzerland-builder` (untouched by the revert).
- Ticino and builder PRs go against `ticino` / `switzerland-builder`, never main: check a PR's base before merging.
- Git now counts those commits as merged into main. If they ever must go into main for real, revert the REVERT commit
  first; a plain merge of switzerland-builder would bring in only its newer commits.
- A force-push that rebuilds a branch counts every file as changed: it started ponte_ref.yml and ponte_test.yml
  (path triggers on their stamps) and the first would have committed the raw data again. Cancel them at once
  (`gh api -X POST .../actions/runs/<id>/cancel`) or give such workflows only `workflow_dispatch`.
- A force-push of a branch restarts every workflow whose push paths the branch touches: two rebases of the roofs
  branch reran roofs_pack.yml (it committed nothing new). Check `actions/runs?branch=` after a force-push.
- Merging a release tag into main (v3.5, 2026-12-22): main had moved on (CLAUDE.md split into docs/lezioni, finish
  guard, ruff baseline), so a clean git merge is not the end. `tests.yml` runs on main and failed on 88 FINISH steps
  without a `finish_guard.STEPS` entry (that also stops `build_level.py` at once) and on 36 new F401 findings. Run
  pytest and `ruff_check.py` on the merge before pushing. The perf_* steps run AFTER `game_paths` on purpose: give
  them `after=["*", previous]` instead of moving them. Before pushing a merge to main, list every workflow with a
  push trigger that the merge diff hits: the `foto_*.yml` ones use `branches-ignore` and would have run on main.

## Nightly patches and comparing builds

- Nine group PRs were opened from main at once (#90-#98): three of them changed steep_skin.py (#95, #96, #97) and the
  merge had two real conflicts (the ROAD_CLAMP block, colours vs colours.ground). Run every merged finishing step on a
  `cp -al` copy of the released level before starting a 4-5 h build: islands, bare_concrete, yard_wear, steep_skin
  and steep_yards took 40 min together and caught nothing, but a crash at hour 4 costs the day.
- The release "nightly" was gone (turned into v3.1) with its tag left: `gh release create` on an existing tag keeps the
  tag's old commit. nightly_build.yml now deletes the tag first.
- check_level's network_holes (1,623) has no v3.1 value to compare with (the v3.1 checks were never kept): compare the
  road coverage instead (2 m cells of the roads/surfaces up faces): identical to v3.1 but 7 cells. Keep
  `nightly_reports.zip` of every release build in the repo's verifica folder from now on.
- nightly_patch.yml runs any finishing step on the nightly zip (MOD.FN): unzip, run, `find -newer marker | zip -@`,
  upload with --clobber (only a workflow can upload assets; the cloud gets 415).
- road_seams got a second part (sags, 1c09ad3) after its first version was already patched into the nightly zip. Running
  the whole step again would ramp the seams a second time (stacked ramps up to 78 cm): road_sags_step (steps=False) lifts
  the sags alone. Ask whether a step is idempotent before patching a new version of it onto a zip that has the old one.
- Finish step guard (2026-12-21, docs/finish_steps.md): `build_level.py --finish` keeps a record in
  `levels/<name>/finish_steps.json` and refuses a step that is not idempotent when the record has it, or when the
  level has no record (every zip released before 2026-12-21): `--force` when you know the level lacks it. A misspelt
  step name used to be skipped without a word; now it is an error. nightly_patch.yml calls MOD.FN directly and does
  not see the record. Found by running steps twice on a v3.1.1 copy: `catenary` appends its masts and wires to the
  railway group, so a rerun on a released level doubles them (43 -> 86 -> 129 lines); `wall_feet` is no fixed point
  (0.1 mm more per run). Steps that looked idempotent from their docstring were not: check with a run twice.
- Comparing two runs of a step by file hashes: `bng.pid()` is `uuid4`, so every run of a step that writes a SimGroup or
  object with a persistentId gives different bytes (grass, ambient_sounds, stop_paint, bus_shelters...). Compare
  with the uuids masked (regex on the 8-4-4-4-12 pattern), or the same code looks like it changed the level.
- main's pipeline (the v3.1.x steps) cannot read the v3.4 zip: v3.4 ships compiled shapes, and every step that reads a
  .dae stopped with UnicodeDecodeError (bare_concrete, stop_paint, parking, roof_posts...). Try main's steps on the
  v3.1.1 zip (the last before the .cdae shapes).
- Compare a test build with the last nightly by the road mesh it covers (roads/road_*.dae on a 4 m grid), not only
  by check_level counts: network_holes rose 418 -> 1417 and the cells showed two causes, the intended banks and
  network.LakeCut removing the paved yards on the Tresa valley floor (at lake level, 2026-10-21).

## Releases

- The cloud session cannot edit a release either (PATCH .../releases/<id>: 403 "not permitted for this session type",
  2026-10-23): a change to the nightly notes goes into beamng/nightly/v31_notes.md and reaches the release only with the
  next workflow that rewrites the notes.
- `gh release download` fails in the cloud (GraphQL blocked): download release assets through the REST API
  (`gh api .../releases/tags/<tag>`, then the asset URL with `Accept: application/octet-stream`).
- Cloud sessions cannot create, edit or delete releases or their assets (403 "not permitted for this session type",
  2026-10-23, publishing v3.1). Do it from michi's PC through Remote Control: gh is logged in on the Linux PC; on
  Windows the main PC install gh with winget and let michi enter the device code. A nightly becomes a release
  without re-upload: delete the old assets, rename the zip (PATCH releases/assets/<id>), `gh release edit --tag`.
  Read the asset id from the release itself: an id passed on between threads was wrong (669661675, real 669853164).
  the main PC has no winget (gh zip from github.com/cli/cli/releases, in %LOCALAPPDATA%\Programs\GitHubCLI), and the
  RC safety filter blocked `gh auth login --web` ("Create Public Surface"): michi must log in himself or say yes in the thread.
  With michi's "sì" in the thread it ran; gh is now logged in on the main PC (%LOCALAPPDATA%\Programs\GitHubCLI).
  v3.1 was published this way (2026-10-23 23:16Z): the nightly release is gone (only its git tag is left), so the next
  nightly workflow has to create the release again.
- A release needs two branches: one with the code + release workflow (the tag points there) and one from main with the
  README/site for the PR. v3.3 (2026-12-18) used one branch for both; auto mode then refused the force-push that would
  have reset it to main, and the docs went out on a second branch. Plan both branches before the first push.
- release_v3.4.yml ended with `gh release view --json url,assets,isLatest`: isLatest is no field of `gh release view`, so the
  run showed failure although the release had been created (2026-12-20). Read the release through the REST API before
  calling a release run failed. v3.4 used ONE branch from main for the release workflow and the docs (`--target` = the
  code commit the zips were built from), so no second branch was needed.
- The repository has more than 100 releases (drafts included) since 2026-12-26, and the list puts the drafts first: every published
  release, the stable map too, is on page 2. `releases?per_page=100` alone finds no stable version any more (launcher.yml, release.yml
  and the Ticino's publishing were hit). Read every page: `gh api --paginate ... --jq '.[] | ...'`; the filter runs once per page, so a
  "first two" goes outside it (`| awk 'NR <= 2'`). In PowerShell: `--jq '.[] | tojson' | ForEach-Object { $_ | ConvertFrom-Json }`. The
  launchers and the BeamMP server ask without a login: they see only the published ones (about 40).
  `Core/GitHub.cs` reads every page too: the build's tests use a token and see the drafts.

## One release workflow (release.yml, 2026-12-21)

- Releases are published by `release.yml` from a parameter file `beamng/release/<version>.json` (docs/manutenzione.md);
  do not write a new release_vX.yml. The release notes are in `docs/release/`.
- First test run failed: a value written to `$GITHUB_ENV` is only visible from the NEXT step, not later in the same
  step (`gh api .../commits/$TARGET` got an empty sha, HTTP 422). Read such values in a following step.
- A 1.5 GB `gh release download` on a runner was cut once ("connection reset by peer"): retry big downloads.
- A workflow on a branch can only be tested by a push that touches its trigger paths: a commit that changes only
  the workflow file did not start it (paths: `beamng/release/*.json`).

## The Discord message (discord_changelog.yml, 2026-12-24)

- A release created by a workflow with its GITHUB_TOKEN starts no `release` event: a workflow with only `on: release`
  would never have run. It follows `release.yml` with `workflow_run`, which works only once the file is on main. A new
  workflow that publishes stable releases must be added to its `workflows:` list.
- Do not trust the result of the release run (v3.4 failed after creating the release): the latest release is announced
  when it was published after the run started.
- The pictures of the notes point to main and are there only after the docs PR is merged: the script then takes them
  at the commit of the release run.
- discord.com is blocked in the cloud container (403): try the text with `--dry-run`, send only from GitHub Actions.
- The text cut automatically out of the English notes was correct and dull (v3.5, v3.6): since 2026-12-24 every version
  has its own text, `docs/discord/<version>.md`, in Italian, with jokes and swear words (michi).
- News that is no release (the Ticino): input `news`, started with `ref` = the branch, so it goes out before a merge. The
  workflow's inputs are read from that branch.
- A branch set back to main and pushed starts every push workflow whose paths main has changed since (Release, "exists
  already", harmless): `[skip ci]` in the head commit. It also skips the tests of a PR: the last commit before a PR must not have it.
- The first cut of long bullets ended lists at a comma as if they were complete ("77 lamps, far fewer pallets"): now "…".

## Publish zips with publish_zips.py (2026-12-24)

- Every zip that players install goes on its release with `beamng/release/publish_zips.py` (nightly_build.yml, nightly_patch.yml and
  release.yml do), never with a bare `gh release upload`: it makes the update files (`<zip>.<sizes of the old zips>.mngpatch`) with which the launcher
  downloads only what changed. Without them everything works, but every update is a whole download.
- 2026-12-28: the second Ticino nightly went out with `patches=no` (publish.txt), to save API requests: all 27 GB to download again for whoever had
  the first one of the same day. Only for the FIRST version on a tag; from the second on leave the line out.
- The old zips must still be on the release when it runs: never delete the release or its zips first (nightly_build.yml did).
- It writes a zip of Info-ZIP again with Python's `zipfile` (same files, names and dates, other sha256), because only those bytes
  can be made again on a player's PC. So test, sign off and note the sha256 of the nightly AFTER it is published;
  release.yml publishes the tested bytes (`--as-is`).
- `os.pread` is missing on Windows: make update files on Linux.
- Zips built the same way every time make small updates: keep file names, order inside meshes and random seeds stable
  between builds. `bng.pid()` (a new uuid4 per run) costs a few bytes each, a mesh cut in another order costs the file.
- One update file per old version. The first form had all the old versions in one file: fine from v3.5 alone (4.5 MB), but with
  v3.4 added every player downloaded 215 MB, found by the dry run of release.yml. The size of the old zips in the name
  tells the launcher which file is its own, without reading a zip.
- The hill climb levels: `cronoscalata.yml` cuts them out of a release and publishes each with publish_zips.py
  (`--tag cronoscalata --match '<level>.zip'`), since v3.6. Up to then it lived on another branch, used `gh release upload` and wanted
  a `_skin.zip`.
- A new zip step written before this rule kept the bare upload (the first `publish` of nightly_v36_ground.yml, 2026-12-24) and
  packed with Info-ZIP: seen only when main was merged into the branch, one hour before the release, and the zip had to be
  written again BEFORE its last test in the game (mode `normalise`), because the bytes that are tested are the ones that go
  out. Merge main into a long branch before the last build, not after it.

## v3.6, from the nightly to the stable release in one afternoon (2026-12-24)

- michi may turn a nightly into the release at any moment ("lascia stare le gomme rilascia la nightly come stabile"): keep the
  notes, the pictures and the texts of the site ready while the last build runs.
- A merge of main into the branch starts every workflow whose paths main touched meanwhile (update_test_release.yml would have
  run): `[skip ci]` in the merge commit, then a separate commit with the stamp.
- What was still at an old version after v3.5, found by reading everything again: the badge of the README (3.4), docs/gallery.md (no
  v3.5), the requirements on download.html (`install.8`, still the figures of v3.2), "What is new" links of old news that led to
  the newest version. After a release: `grep -rn "<old version>" README.md web docs/*.md`, and read what stands there about sizes and
  memory, which names no version.
- The draft release that holds the test zip must hold ONE `magliaso_pura*.zip`: release.yml takes every other one for an old
  version that players have.
- Check every number and every "no more ..." of the notes against the reports of the build that goes out, not of one's own copy,
  and let someone else do it: 14 straightened walls had become "the walls have a straight top", "782 of 916 places closed" were
  worked on, not closed, and seven figures came from the copy of the build before.
- Replacing a zip on a release takes minutes, and `gh release upload --clobber` deletes the old one first: with the new map
  under the name of the old one, a launcher that looked then would have found the old `_skin.zip` alone. publish_zips.py takes
  the old zips away first now, and uploads the new one last.
- One 503 of GitHub stopped a copy job of `ticino_publish.yml` (2026-12-26) and with it the publishing, half the zones new and half old on the public
  release: rerun the failed jobs at once (what is there already is skipped). `publish_zips.gh` now tries again by itself.
- **More than 100 releases (2026-12-26):** `releases?per_page=100` without paging no longer found `ticino-nightly` and `ticino-all-cdae`: the publishing run made an
  empty draft with the same tag, copied all the zips, then stopped before the notes. Lookups go through `gh api --paginate ... | sed -n 1p` (not `head -1`:
  with pipefail it ends the step with 141) and take a published release before a draft of the same tag. launcher.yml has three such lookups left.
- Discord news (2026-12-26): a dry run before the push makes raw.githubusercontent.com answer 404 for the pictures for some minutes, and a message can go out
  without them. Push first, dry run until the pictures are in it, then send; a message without pictures is mended with `edit`, not sent again.
- release.yml stopped at `mv` ("are the same file") when the zip on the draft already had its final name (first run of v3.6.1, 2026-12-24;
  nothing was published). It renames only when the names differ now. To start it again the json must change in the same push.

## v3.6.2, a nightly published as it is (2026-12-25)

- Look at which nightly is the last one before taking the draft for it: it was named after v3.6.1 (`magliaso_pura_v3.6.1_nightly.zip`) and
  its notes said what was in it. A comparison of names and CRCs in the two zips (a minute after both downloads) showed that only
  files of the billboards differ from v3.6.1, and that the tyre script is still in.
- The release run waits in the queue behind the zone builds of the Ticino, which hold all the runners: look at the runs in
  progress before promising a time.
- The step's new code could not come to main with the release: `cartelloni.py` of the Ticino branch imports `ZONE` from its
  `config.py`. The place that says so is row 24 of docs/problemi_noti.md.

## v3.6.3, vehicle files added to a released zip (2026-12-25)

- No level was built: `beamng/nightly/add_vehicles.py` writes the files of `beamng/mod` into a copy of the released zip and checks that
  every other entry stays the same. Run on the cloud container (2 minutes with the download) it gives the same sha256 as on the
  GitHub runner, so the result can be checked before the runner is free.
- The hill climb levels were not cut again: nothing of the map changed, only vehicles.

### An upload that never ends (Ticino version 2, 2026-12-27)

- The copy of `ticino_base_1.zip` to the public release hung for 35 minutes (`gh release upload`, asset in state `starter`), with the old
  base_1 already gone: the public Ticino had no whole base meanwhile. Now each upload has a time limit, the unfinished asset is deleted and
  the upload tried again. A `starter` asset is not counted as a zip the players have.
- After a run that stopped while it replaced zips, write `resume=yes` in `beamng/ticino/publish.txt` for the next one: it keeps the update files already
  made from the old zips (a new run would make them from the half-replaced set and delete the good ones). Take the line away afterwards.
- A look at the assets' `state` and upload times after 20 minutes would have shown it; I waited 40.
- swap_buildings.yml and ticino_all.yml uploaded with a bare `gh release upload` in a retry loop: a hung upload never returns, so the loop never
  retries, and the old asset is already deleted (ti_1_5, 2026-12-27: 50 min on 0.9 GB, a second run waiting behind it). Every upload in a workflow
  gets `timeout 900`, and the "starter" asset that a cut upload leaves is deleted before the next try. The same hang had hit publishing that day.

- **A hung `actions/checkout` holds the whole run** (2026-12-28): one of 64 slice jobs sat in its checkout for 40 minutes with no end, and the next run (the
  last zones and the base) waited behind it. The checkout steps of `ticino_all.yml` and `swap_buildings.yml` now stop after 10 minutes. When all other jobs of a run
  are done and one stands still in its first steps: put its zone in the list of the next run, push, then cancel the run.
- **Look for the tag among the DRAFTS too before choosing a new one** (2026-12-28): `ticino-test` looked free (no git tag), but a draft of October has it, with other files
  in it and a workflow that deletes the release of that tag. The launcher had been published with it and needed another version. The untested Ticino
  is on `ticino-next`.
- **The workflow token has 1000 API requests an hour for the whole repository** (2026-12-28): the swap of 87 zones and 87 slices in the same hour used them up;
  eight slices failed with "HTTP 403: API rate limit exceeded for installation". `beamng/ticino/gh_wait.sh N` waits until N requests are left; the slices, the base and the publisher call it.

### The Malcantone's textures as DDS (step `textures_dds`, 2026-12-29)

- Tried on the nightly v3.7: 700 of 704 PNGs converted in 67 s with 4 processes, zip 2,023,120,096 -> 1,987,856,691 B with
  `rezip.py`, `level_check.py` without a fault. The DDS are 884 MB unpacked instead of 263 MB of PNG, but they deflate well: no split needed.
- Four pictures stay PNG, a side is no power of two: `t_sole_pv`, `t_manno_doghe`, `t_ponte_slabs`, `t_stz_glass`. Make new
  pictures with sides that are powers of two.
- It is ALWAYS the last step of the `malcantone` line. The workflow starts from the latest stable release: once a stable has DDS, a step
  that opens a PNG of the level (dirt_roads reads its own `t_sterrata_*_o.data.png`) or names an old one no longer finds it. Read the
  .dds then (PIL opens BC4, BC5 and BC7).
- Not seen in the game yet: the gain at the first drive must be measured with `temp/levels/magliaso_pura` moved aside.
- Running the whole pytest in one process beside other heavy jobs ran into my 500 s limit; `-n 4` (pytest-xdist) takes 160 s.

## The whole Malcantone level from scratch again (malcantone_build.yml, 2026-12-31)

- v3_build_test.yml (last run in October) and nightly_build.yml (12 December) no longer build today's level: no meshoptimizer and
  libigl, no fonts, everything in one job of 6 h at most, and the cadastre from geodienste.ch, which refuses the runners.
  Since then the level was only patched. malcantone_build.yml uses the jobs of the zone builds with the zone name
  `magliaso_pura`: several jobs, the cadastre from the draft catasto-ticino, a failed step can go on with
  "[malcantone finish <run id>]" for 2 days. It starts with a line in beamng/verifica/malcantone_stamp.txt.
- An empty environment variable is not an unset one: MAGLIASO_OSM_PINNED='' for the zones would have switched off the
  `setdefault` of build_level.py. Variables for one case only go to $GITHUB_ENV in a step.
- First stop of malcantone_build, after 2 h: `muralto` (Locarno) ran in the Malcantone level and found no ground. area.here answers
  yes to every place when no zone is set, and only some steps by hand look further. zone_steps.skip now leaves a place out
  that is more than NEAR m from the Malcantone. Since December nobody had run the whole chain on this level, so nobody saw it.

## No build reads an old release any more (2026-12-31)

- Every build downloaded the 104 MB zip of release v1.1 "for the neutral textures". Reading the code showed that only one file of it was
  still used, the material definitions of the game's trees (36 kB). It is `beamng/dati/forest_materials.json` now, and MAGLIASO_REFERENCE_ZIP
  is gone. Look at what is really read from an old zip before planning a replacement for it.

## Many steps in one swap run out of memory (2026-12-31)

- The first try of the whole new line on Lugano (ti_1_0, 13 steps on a finished level) was killed three times on a machine of 16 GB, the size of the GitHub
  ones. Python gives little back: after `sign_names` the process held 5.7 GB, after `house_looks` 6.4 GB, and each worker of the next step starts as a
  copy of it. Now `swap_buildings.apart` runs every later step in a process of its own, and `fault_count` every counter.
- A counter in a process of its own counted as a worker for `tilepool.workers()` and so got no workers: `calm_lines` took over 7 minutes for its count
  instead of 3.5. `tilepool.MAIN_PID` names the process that may start workers.
- Killing the main process leaves its forked workers behind, 5.5 GB each at most: look for them (`ps`, parent 1) before the next try.
- `level_check` on the first zone found what no counter had: shapes that still named a sign page `sign_names` had taken away, and two materials with one
  persistentId. Run it on every trial, not only the counters.
- A zone zip of `ticino-zones-swap` has its dirt bands already: a trial of a whole line starts from the zip of the last full build (`ticino-zones-v39`).
