# Notes for Claude sessions on MagliasinaNG

Rules that hold for every session. The lessons of earlier sessions (mistakes made and what to do instead) are in
`docs/lezioni/`, one file per topic: read the file of the topic you work on before changing code there. Add to those
files when a new mistake costs time (see "Documenting errors" below).

## Working with michi (the owner)

- Reply to michi in Italian. Times in Europe/Zurich (CET in winter, CEST in summer). Few subagents.
- No PRs and no merges without asking michi first. Show the 3D renders and wait for the owner's OK before running the
  GitHub Actions rebuild workflow (the old notes, written in a session of collaborator popularcat, said "cat's OK").
- Push work often. An earlier session lost the fuel stations module because it was never pushed.
- Document every error and failed attempt (bugs found, failed attempts, wrong assumptions, crashes, their causes and
  fixes) in the docs/lezioni file of its topic (michi, 2026-10-20: "sempre").
- Keep the README "Known limitations" up to date when one gets fixed (the fixed row goes to the CHANGELOG). The README
  is for players (current version only, ~200 lines): history and measures go to CHANGELOG.md, pictures to
  docs/gallery.md. Check links with `python3 docs/tools/check_readme_links.py`.
- Known problems of the map are in `docs/problemi_noti.md` (with their issue number when one exists): ask michi
  before opening a new issue.
- v3.0.40 and later rounds: one thread integrates and builds; only it opens the release PR. Two other threads opened
  PRs (#80, #81) from branches that carried the whole integration branch to main and they had to be closed.
- Untested builds for michi go to the GitHub pre-release "nightly" (`nightly_build.yml`, started by changing
  `beamng/nightly/stamp.txt`), never the latest release; michi tests them on the main PC.
- Zips that players install go on a release only with `beamng/release/publish_zips.py`, while the old zips are still there: it
  makes the update files with which the launcher downloads only what changed (docs/lezioni/build_e_release.md).
- main is the Malcantone only. Ticino and builder PRs go against `ticino` / `switzerland-builder`, never main:
  check a PR's base before merging (PR #113 was merged into main by mistake, see docs/lezioni/build_e_release.md).
- Only `ticino` writes into the common zone drafts (beamng/ticino/draft_guard.sh). A build from another branch needs a draft of its own on the
  first line of beamng/ticino/zones_release.txt; push a branch with old stamps in it with `[skip ci]` (docs/lezioni/ticino.md, 2026-12-31).
- In-game tests that do not measure FPS: cap the frame rate at 30 fps. At the end restore the player's mod zip and
  temp cache and remove every test file from the user folder (docs/lezioni/test_nel_gioco_pc.md).
- Do not use the laptop for load tests. Names of michi's PCs, user folders and similar personal details stay out of
  the files in git: write "the main PC" / "the laptop". The mapping is in `docs/pc_locali.md`, which is in .gitignore
  (only on the machine that has it; ask the coordinator for it otherwise).
- No Google or Street View anywhere in the repo's docs or root files (michi, 2026-12-20).

## Limits of the cloud container

- No access (proxy 403) to swisstopo (data.geo.admin.ch, api3), geodienste.ch, Overpass, the BFS register
  (public.madd.bfs.admin.ch), Mapillary, Hugging Face, documentation.beamng.com, jsdelivr, dot.net, image sites
  (Wikimedia Commons, Unsplash, Pexels, Pixabay, Flickr, Openverse), img.youtube.com, Google tag/ads hosts, the
  leaderboard worker. Compute what needs them in a small GitHub workflow that commits a small result to the branch.
- Actions artifacts and run log zips are blocked: read logs with `get_job_logs` (return_content) or attach reports to
  a release. Release assets CAN be downloaded (curl `github.com/.../releases/download/<tag>/<zip>`, or the REST API
  with `Accept: application/octet-stream`; `gh release download` fails, GraphQL is blocked).
- The cloud session cannot upload release assets (415), cannot create, edit or delete releases or their assets (403
  "not permitted for this session type"), and cannot dispatch a workflow that is not on the default branch (404).
  Give a new workflow a push trigger on a stamp file of the branch; publish releases from a workflow or from michi's
  PC through Remote Control. Details: docs/lezioni/build_e_release.md.
- A force-push restarts every workflow whose push paths the branch touches: check `actions/runs?branch=` after one and
  cancel what should not run.
- The container idles when no turn is active: keep a foreground wait loop while a long job runs
  (`timeout 590 bash -c 'until grep -qE "BUILD DONE|Traceback" LOG; do sleep 20; done'`).
- pip can hang with no output: run it with `timeout` and `--progress-bar off`. `/usr/bin/time` is not installed.
- SendUserFile and the project folder take files under 20 MB.

## Shell traps

- `pkill -f` / `pgrep -f` kill your own shell (exit 144) when the pattern appears anywhere in your command line,
  even with the "[b]racket" trick if the plain name comes later in the same command. Find the PID first
  (`ps aux | grep "[n]ame"` or `pgrep -af "^python3 name"`), then `kill <pid>` in a separate call.
- PowerShell variable names ignore case (`$plan` and `$Plan`, `$w` and `$W` are one variable); `"$var:text"` is a
  scoped variable, write `"${var}:text"`; `Start-Process -ArgumentList` does not quote arguments with spaces;
  `[System.Windows.Forms.Screen]::AllScreens` is cached inside a long-running process.
- `git commit` during an unfinished rebase folds the commit into the one being picked: `git rebase --continue` first.
- Check every edited workflow with `python3 -c "import yaml; yaml.safe_load(open(f))"` before pushing.
- More in docs/lezioni/shell_e_strumenti.md.

## Building the level

- Paths come from `MAGLIASO_*` variables or `beamng/pipeline/.env` (copy `.env.example`); `python config.py` shows
  them. `MAGLIASO_ROOT` is required (ConfigError otherwise). On the cloud, mirror `v3_build_test.yml`'s env.
- A full build takes about 3.5 h; `build_level.py --finish <steps>` reruns single finish steps. After a restart
  mid-build, resume from the failed step instead of starting over.
- Never run whole-terrain analysis (full 8192x8192 arrays, the 0.5 m DTM) while a build runs (OOM). Keep
  OPT_WORKERS at 4 and PATCH_WORKERS at 2 on the 14 GB PC; michi wants about 3 parallel workers at most.
- The build rewrites files in `beamng/dati` (e.g. `ponti.json`): `git checkout -- beamng/dati` before committing.
- In a combined round, build only once, when every thread is ready.
- Only hand-made buildings changed (a zone or the Malcantone): do NOT build again, use `swap_buildings.yml` (minutes; docs/lezioni/ticino.md, "Only the
  changed buildings"). Changed ground, roads or AI still need the full build.
- Finish steps are not all idempotent (skin_grass, sidewalks, road_seams, steep_skin on a released level...): ask
  whether a step is idempotent before running it again on a zip that already has it. `build_level.py --finish`
  refuses such a step when the level's `finish_steps.json` has it or the level has no record (`--force` overrides);
  a new FINISH step needs an entry in `finish_guard.STEPS` and a row in docs/finish_steps.md.

## Trying a finish step on a copy (`cp -al`)

- Download the released zip (seconds with curl), extract it and run the step on the folder (`bng.LevelFiles` takes a
  folder, not a zip). Work on a `cp -al` copy: bng.LevelWriter replaces files with os.replace, so the hard-linked
  original stays as it was. Anything you write yourself (PIL `save`, a rewritten .ter) must remove the file first
  and write a new one, or it writes into the original too.
- A copy that render3d should draw must be called `magliaso_pura` (render3d takes the level name from the folder).
- A rerun of a step on a released level is not a clean "before": later steps changed things and some steps act a
  second time. Compare a "before" run and an "after" run on the same copy.
- To patch a released zip: unzip, run, `find -newer marker | zip -@` (nightly_patch.yml does this on GitHub).
- More in docs/lezioni/dati_e_workflow_cloud.md and docs/lezioni/render_e_verifica.md.

## Index of the docs

| File | Topic |
|---|---|
| docs/gallery.md, docs/how_the_map_is_made.md, docs/quality_and_verification.md, docs/sources_and_licences.md, docs/repository_layout.md | Player docs moved out of the README (2026-12-21) |
| docs/problemi_noti.md | Known problems of the map, with place, coordinates and state |
| docs/lezioni/build_e_release.md | Building, branches and merges, nightly patches, releases |
| docs/lezioni/dati_e_workflow_cloud.md | What the cloud cannot reach, data extracts, getting results in and out, checking a step on a released level |
| docs/lezioni/shell_e_strumenti.md | pkill/pgrep, PowerShell, git, pip, ffmpeg, numpy, PIL, Python |
| docs/lezioni/test_nel_gioco_pc.md | In-game tests on the PCs: launching, mods, Remote Control, cameras, screenshots, videos |
| docs/lezioni/render_e_verifica.md | render3d cameras and what it draws differently from the game |
| docs/lezioni/terreno.md | Terrain heights, carves, lake, yards and bare layers |
| docs/lezioni/scarpate_steep_skin.md | Cut slopes: the steep_skin geometry, colours, textures, steep yards |
| docs/lezioni/muri.md | Walls: holes, gaps, feet, saw-tooth tops |
| docs/lezioni/ponti.md | Bridges, the Via Golf underpass, the railway |
| docs/lezioni/strade_e_cordoli.md | Road seams and sags, pavements and kerbs, roundabouts, paved edges, road wear, asphalt age |
| docs/lezioni/piazze.md, docs/piazze_foto.md | The squares: paving and furnishing (Ticino), photos looked at |
| docs/lezioni/segnaletica.md | Bus stop paint, all lines and arrows read in the aerial photo (lines_orto), islands, bus shelters, street furniture, crossings from the aerial photo, jetties and boats, signs before the motorway entrances (Ticino) |
| docs/lezioni/edifici_e_tetti.md | Floating roofs, roof details, buildings from photos, landmarks |
| docs/lezioni/vegetazione.md | Far-tree imposters, undergrowth, forest floor |
| docs/lezioni/traffico_e_ai.md | AI roads, lanes, islands, give way, parking |
| docs/lezioni/gare_e_classifiche.md | Time trials, leaderboards, the hill climb levels cut from each stable release |
| docs/lezioni/launcher.md | The Windows launcher |
| docs/lezioni/dati_prestazioni.md | Anonymous performance data: what is measured, sent and kept, the Cloudflare worker and its overview page |
| docs/lezioni/beammp_server.md | The official BeamMP server and its self-updater |
| docs/lezioni/mac.md | The map on a Mac with BeamMac, the install script beamng/mac/install_mac.sh |
| docs/lezioni/sito.md | The website (web/) |
| docs/lezioni/luci_e_suoni.md | Night lights and ambient sounds |
| docs/lezioni/foto_di_riferimento.md | Street photo reference (Mapillary, Panoramax), reference crops |
| docs/cadenazzo_foto.md, docs/lugano_sud_foto.md, docs/aree_a2_foto.md, docs/ambri_foto.md, docs/mogno_foto.md, docs/corippo_sonogno_foto.md, docs/tamaro_foto.md, docs/faido_foto.md, docs/serfontana_foto.md, docs/gurin_foto.md, docs/brissago_foto.md, docs/foroglio_foto.md, docs/riva_foto.md, docs/manno_foto.md, docs/muralto_foto.md, docs/via_zurigo_foto.md | Photo credits of the places by hand (Ticino) |
| docs/lezioni/ticino.md | Only on branch `ticino`: the streaming level of all Ticino (zones, slices, base, Lua streamer, helper, installer, tests). Push Ticino work only to `ticino` |
| docs/lezioni/godot.md, shared/README.md | The Godot port (`godot/`, `shared/`): exporter, game, sync (`shared/sync.py`), licences |
| docs/lezioni/case_e_terreno_consegna.md | Hand-over of the new houses and the clean ground: where the steps go, which lines, what comes after |
| docs/finish_steps.md | The FINISH steps: reads, writes, idempotent, dependencies; the record finish_steps.json and --force |
| docs/tests.md, docs/lezioni/test_automatici.md | Fast pytest suite of the pipeline (`python -m pytest beamng/pipeline/tests`, ~1 s) and the ruff lint |
| docs/studi/ | Studies and plans (Malcantone, Ticino, switzerlandNG) copied from the project docs, with an index |
| docs/pc_locali.md | Not in git: names of michi's PCs and personal paths |
